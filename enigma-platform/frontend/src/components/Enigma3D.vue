<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'
import { LineSegments2 } from 'three/examples/jsm/lines/LineSegments2.js'
import { LineSegmentsGeometry } from 'three/examples/jsm/lines/LineSegmentsGeometry.js'
import { LineMaterial } from 'three/examples/jsm/lines/LineMaterial.js'

const props = defineProps({
  rotors: { type: Array, default: () => ['I', 'II', 'III'] },
  positions: { type: Array, default: () => ['A', 'A', 'A'] },
  reflector: { type: String, default: 'B' },
  pathData: { type: Object, default: null },
  autoRotate: { type: Boolean, default: false },
  wiring: { type: Object, default: () => ({}) },
})

const emit = defineEmits(['key', 'segment', 'done', 'inspect', 'cover'])

const host = ref(null)
const error = ref('')

/* ---------------- 常量 ---------------- */
const ALPHA = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('')
const STEP = (Math.PI * 2) / 26

const ROTOR_R = 0.46
const ROTOR_H = 0.34
const ROTOR_Y = 1.5
const ROTOR_Z = -0.75
const REFLECTOR_X = -1.42

const DECK_TOP = 1.05 // 键盘板、灯板表面
const KEY_ROWS = ['QWERTZUIO', 'ASDFGHJK', 'PYXCVBNML']
const KEY_GAP = 0.3
const KEY_ROW_Z = [0.74, 1.06, 1.38]
const LAMP_GAP = 0.205
const LAMP_ROW_Z = [0.1, 0.3, 0.5]

const PLUG_Z = 1.56
const PLUG_W = 4.9
const PLUG_H = 0.66
const PLUG_Y = 0.61

/* ---------------- 场景对象 ---------------- */
let scene, camera, renderer, controls, clock, rafId, resizeObserver
let root = null
let pathGroup = null
let pathObj = null
let pulse = null
let pulseTrail = []
let harness = null
let harnessMat = null
let paths = []
let pathDots = null
let pathSeq = 0
let pathDirty = false
let lastPathRebuild = 0
const PATH_COLORS = [0xffc861, 0x5fc9ff, 0xff9ad5, 0xb6e34b, 0xc39bff, 0x7ef0c0, 0xffb37a, 0x9fd0ff]
let hoverBox = null
let raycaster, pointer
let rotorParts = []
const parts = new Map()
const partPickables = []
const keyMeshes = []
const keyMats = {}
const lampMats = {}
const lampGlows = {}
const texCache = new Map()

/* ---------------- 纹理工具 ---------------- */
function roundRect(g, x, y, w, h, r) {
  g.beginPath()
  g.moveTo(x + r, y)
  g.arcTo(x + w, y, x + w, y + h, r)
  g.arcTo(x + w, y + h, x, y + h, r)
  g.arcTo(x, y + h, x, y, r)
  g.arcTo(x, y, x + w, y, r)
  g.closePath()
}

function makeTexture(key, w, h, draw) {
  if (texCache.has(key)) return texCache.get(key)
  const c = document.createElement('canvas')
  c.width = w
  c.height = h
  draw(c.getContext('2d'), w, h)
  const t = new THREE.CanvasTexture(c)
  t.colorSpace = THREE.SRGBColorSpace
  t.anisotropy = 4
  texCache.set(key, t)
  return t
}

function letterTexture(letter) {
  return makeTexture(`letter:${letter}`, 96, 96, (g) => {
    g.fillStyle = '#0f1418'
    g.fillRect(0, 0, 96, 96)
    g.fillStyle = '#ffc861'
    g.font = 'bold 58px Consolas, "Courier New", monospace'
    g.textAlign = 'center'
    g.textBaseline = 'middle'
    g.fillText(letter, 48, 52)
  })
}

function windowTexture(name, letter) {
  return makeTexture(`win:${name}:${letter}`, 140, 176, (g) => {
    g.clearRect(0, 0, 140, 176)
    g.fillStyle = 'rgba(8,12,15,0.94)'
    roundRect(g, 5, 5, 130, 166, 16)
    g.fill()
    g.strokeStyle = 'rgba(210,162,76,0.65)'
    g.lineWidth = 4
    g.stroke()
    g.fillStyle = '#8d9dab'
    g.font = 'bold 24px Consolas, monospace'
    g.textAlign = 'center'
    g.textBaseline = 'middle'
    g.fillText(name.length > 6 ? name.slice(0, 6) : name, 70, 40)
    g.fillStyle = '#ffc861'
    g.font = 'bold 82px Consolas, monospace'
    g.fillText(letter, 70, 116)
  })
}

function glowTexture() {
  return makeTexture('glow', 128, 128, (g) => {
    const grad = g.createRadialGradient(64, 64, 2, 64, 64, 62)
    grad.addColorStop(0, 'rgba(255,235,190,0.95)')
    grad.addColorStop(0.35, 'rgba(255,190,90,0.55)')
    grad.addColorStop(1, 'rgba(255,170,60,0)')
    g.fillStyle = grad
    g.fillRect(0, 0, 128, 128)
  })
}

function plugboardTexture() {
  return makeTexture('plugboard', 1040, 140, (g, w, h) => {
    g.fillStyle = '#0d1216'
    g.fillRect(0, 0, w, h)
    g.strokeStyle = 'rgba(210,162,76,0.25)'
    g.lineWidth = 4
    g.strokeRect(2, 2, w - 4, h - 4)
    ALPHA.forEach((ch, i) => {
      const row = Math.floor(i / 13)
      const col = i % 13
      const cx = ((col + 0.5) / 13) * w
      const cy = ((row + 0.5) / 2) * h
      g.beginPath()
      g.arc(cx, cy, 26, 0, Math.PI * 2)
      g.fillStyle = '#05080a'
      g.fill()
      g.strokeStyle = 'rgba(210,162,76,0.6)'
      g.lineWidth = 3
      g.stroke()
      g.fillStyle = '#e8cf98'
      g.font = 'bold 34px Consolas, monospace'
      g.textAlign = 'center'
      g.textBaseline = 'middle'
      g.fillText(ch, cx, cy + 1)
    })
  })
}

/* ---------------- 位置换算 ---------------- */
function letterXZ(rows, gap, rowZ, letter) {
  for (let r = 0; r < rows.length; r++) {
    const c = rows[r].indexOf(letter)
    if (c >= 0) return { x: (c - (rows[r].length - 1) / 2) * gap, z: rowZ[r] }
  }
  return { x: 0, z: rowZ[1] }
}

const keyXZ = (letter) => letterXZ(KEY_ROWS, KEY_GAP, KEY_ROW_Z, letter)
const lampXZ = (letter) => letterXZ(KEY_ROWS, LAMP_GAP, LAMP_ROW_Z, letter)

function plugXZ(letter) {
  const i = ALPHA.indexOf(letter)
  const idx = i < 0 ? 0 : i
  const row = Math.floor(idx / 13)
  const col = idx % 13
  return {
    x: ((col + 0.5) / 13 - 0.5) * PLUG_W,
    y: PLUG_Y + ((row === 0 ? 0.75 : 0.25) - 0.5) * PLUG_H,
  }
}

const rotorBaseX = (i) => REFLECTOR_X + 0.62 * (i + 1)

function slotIndex(slot) {
  const map = {
    1: { right: 0 },
    2: { left: 0, right: 1 },
    3: { left: 0, middle: 1, right: 2 },
    4: { left: 0, 'middle-inner': 1, 'middle-outer': 2, right: 3 },
  }
  const table = map[props.rotors.length] || map[3]
  return slot in table ? table[slot] : 0
}

/* ---------------- 部件注册 ---------------- */
function registerPart({ id, kind, group, dir, travel, labels = [], index = -1 }) {
  const d = new THREE.Vector3(...dir).normalize()
  group.userData.partId = id
  parts.set(id, {
    id,
    kind,
    index,
    group,
    dir: d,
    travel,
    base: group.position.clone(),
    offset: 0,
    target: 0,
    labels,
  })
  partPickables.push(group)
}

/* ---------------- 建模 ---------------- */
// 转子内部 26 根接线：右面触点 k 接到左面触点 wiring[k]
function buildRotorWires(name) {
  const w = props.wiring && props.wiring[name]
  if (!w || String(w).length < 26) return null
  const s = String(w)
  const R = ROTOR_R * 0.9
  const pos = []
  for (let k = 0; k < 26; k++) {
    const out = s.charCodeAt(k) - 65
    const a1 = k * STEP
    const a2 = out * STEP
    const steps = 6
    let prev = null
    for (let st = 0; st <= steps; st++) {
      const t = st / steps
      const a = a1 + (a2 - a1) * t
      const rr = R * (1 - 0.42 * Math.sin(Math.PI * t))
      const p = v3(ROTOR_H / 2 - ROTOR_H * t, Math.cos(a) * rr, Math.sin(a) * rr)
      if (prev) pos.push(prev.x, prev.y, prev.z, p.x, p.y, p.z)
      prev = p
    }
  }
  const geo = new THREE.BufferGeometry()
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3))
  const line = new THREE.LineSegments(
    geo,
    new THREE.LineBasicMaterial({
      color: 0xffd98a,
      transparent: true,
      opacity: 0.62,
      depthWrite: false,
    }),
  )
  return line
}

function build() {
  if (root) {
    scene.remove(root)
    root.traverse((o) => {
      if (o.geometry) o.geometry.dispose()
    })
  }
  root = new THREE.Group()
  scene.add(root)
  parts.clear()
  partPickables.length = 0
  keyMeshes.length = 0
  rotorParts = []

  const bodyMat = new THREE.MeshStandardMaterial({ color: 0x1e262d, metalness: 0.55, roughness: 0.55 })
  const deckMat = new THREE.MeshStandardMaterial({ color: 0x161d23, metalness: 0.45, roughness: 0.65 })
  const brassMat = new THREE.MeshStandardMaterial({ color: 0xc9a35a, metalness: 0.95, roughness: 0.3 })
  const steelMat = new THREE.MeshStandardMaterial({ color: 0x98a3ad, metalness: 0.92, roughness: 0.33 })

  /* --- 机身骨架（不可拆，作为参照） --- */
  const base = new THREE.Mesh(new THREE.BoxGeometry(5.6, 0.5, 3.2), bodyMat)
  base.position.set(0, 0.25, -0.05)
  root.add(base)

  const back = new THREE.Mesh(new THREE.BoxGeometry(5.4, 1.45, 0.12), bodyMat)
  back.position.set(0, 1.2, -1.62)
  root.add(back)

  for (const sx of [-2.74, 2.74]) {
    const wall = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.95, 3.05), bodyMat)
    wall.position.set(sx, 0.75, -0.06)
    root.add(wall)
  }

  const deck = new THREE.Mesh(new THREE.BoxGeometry(5.3, 0.1, 1.85), deckMat)
  deck.position.set(0, 0.94, 0.62)
  root.add(deck)

  const shelf = new THREE.Mesh(new THREE.BoxGeometry(3.95, 0.1, 1.2), deckMat)
  shelf.position.set(0, 0.98, -0.78)
  root.add(shelf)

  const postsGeo = new THREE.CylinderGeometry(0.03, 0.03, 0.5, 8)
  for (const xx of [-2.5, 2.5]) {
    for (const zz of [-1.45, 1.45]) {
      const post = new THREE.Mesh(postsGeo, brassMat)
      post.position.set(xx, 0.72, zz)
      root.add(post)
    }
  }

  /* --- 部件：键盘 --- */
  const kbGroup = new THREE.Group()
  root.add(kbGroup)
  const kbPlate = new THREE.Mesh(new THREE.BoxGeometry(5.16, 0.07, 0.9), deckMat)
  kbPlate.position.set(0, 1.015, 1.04)
  kbGroup.add(kbPlate)

  const keyGeo = new THREE.BoxGeometry(0.235, 0.09, 0.235)
  const keySide = new THREE.MeshStandardMaterial({ color: 0x11171b, metalness: 0.55, roughness: 0.45 })
  const keyFaceGeo = new THREE.PlaneGeometry(0.2, 0.2)
  keyFaceGeo.rotateX(-Math.PI / 2)

  for (const letter of ALPHA) {
    const { x, z } = keyXZ(letter)
    const topMat = new THREE.MeshStandardMaterial({
      color: 0x1a2127,
      metalness: 0.5,
      roughness: 0.45,
      emissive: 0x000000,
      emissiveIntensity: 0,
    })
    const key = new THREE.Mesh(keyGeo, [keySide, keySide, topMat, keySide, keySide, keySide])
    key.position.set(x, DECK_TOP + 0.045, z)
    key.userData.letter = letter
    kbGroup.add(key)
    keyMeshes.push(key)
    keyMats[letter] = topMat

    const face = new THREE.Mesh(
      keyFaceGeo,
      new THREE.MeshStandardMaterial({ map: letterTexture(letter), metalness: 0.1, roughness: 0.55 }),
    )
    face.position.set(x, DECK_TOP + 0.091, z)
    kbGroup.add(face)
  }
  registerPart({ id: 'keyboard', kind: 'keyboard', group: kbGroup, dir: [0, 1, 0], travel: 0.85 })

  /* --- 部件：灯板 --- */
  const lampGroup = new THREE.Group()
  root.add(lampGroup)
  const lampPlate = new THREE.Mesh(new THREE.BoxGeometry(5.16, 0.07, 0.62), deckMat)
  lampPlate.position.set(0, 1.015, 0.28)
  lampGroup.add(lampPlate)

  const lampGeo = new THREE.CylinderGeometry(0.062, 0.07, 0.055, 20)
  const lampFaceGeo = new THREE.PlaneGeometry(0.1, 0.1)
  lampFaceGeo.rotateX(-Math.PI / 2)
  const glowMat = new THREE.SpriteMaterial({
    map: glowTexture(),
    color: 0xffc061,
    transparent: true,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  })

  for (const letter of ALPHA) {
    const { x, z } = lampXZ(letter)
    const m = new THREE.MeshStandardMaterial({
      color: 0x241d14,
      metalness: 0.2,
      roughness: 0.35,
      emissive: 0x000000,
      emissiveIntensity: 0,
    })
    const lamp = new THREE.Mesh(lampGeo, m)
    lamp.position.set(x, DECK_TOP + 0.028, z)
    lampGroup.add(lamp)
    lampMats[letter] = m

    const face = new THREE.Mesh(
      lampFaceGeo,
      new THREE.MeshStandardMaterial({ map: letterTexture(letter), metalness: 0.1, roughness: 0.6 }),
    )
    face.position.set(x, DECK_TOP + 0.058, z)
    lampGroup.add(face)

    const glow = new THREE.Sprite(glowMat.clone())
    glow.position.set(x, DECK_TOP + 0.12, z)
    glow.scale.set(0.42, 0.42, 1)
    glow.visible = false
    lampGroup.add(glow)
    lampGlows[letter] = glow
  }
  registerPart({ id: 'lampboard', kind: 'lampboard', group: lampGroup, dir: [0, 1, 0], travel: 1.6 })

  /* --- 部件：插线板（前脸） --- */
  const plugGroup = new THREE.Group()
  root.add(plugGroup)
  const plugTex = plugboardTexture()
  const plugFace = new THREE.MeshStandardMaterial({ map: plugTex, metalness: 0.25, roughness: 0.62 })
  const plugSide = new THREE.MeshStandardMaterial({ color: 0x0d1216, metalness: 0.4, roughness: 0.7 })
  const plugPanel = new THREE.Mesh(new THREE.BoxGeometry(PLUG_W, PLUG_H, 0.1), [
    plugSide, plugSide, plugSide, plugSide, plugFace, plugSide,
  ])
  plugPanel.position.set(0, PLUG_Y, PLUG_Z)
  plugGroup.add(plugPanel)
  registerPart({ id: 'plugboard', kind: 'plugboard', group: plugGroup, dir: [0, 0.2, 1], travel: 1.0 })

  /* --- 部件：转子 --- */
  // 鼓身做成镂空骨架：两端黄铜环 + 8 根纵筋，这样能直接看见里面的 26 根接线
  const drumRingGeo = new THREE.TorusGeometry(ROTOR_R - 0.012, 0.024, 8, 44)
  drumRingGeo.rotateY(Math.PI / 2)
  const drumRibGeo = new THREE.BoxGeometry(ROTOR_H, 0.026, 0.026)
  const studGeo = new THREE.CylinderGeometry(0.022, 0.022, 0.05, 8)
  const hubGeo = new THREE.CylinderGeometry(0.085, 0.085, ROTOR_H + 0.07, 14)
  hubGeo.rotateZ(Math.PI / 2)
  const studMat = new THREE.MeshStandardMaterial({ color: 0xe6c987, metalness: 0.95, roughness: 0.25 })

  // 鼓面上 26 个字母：随鼓一起转，顶部那个字母与窗口读数一致
  const glyphGeo = new THREE.PlaneGeometry(0.2, 0.22)
  const glyphCache = new Map()
  const glyphMat = (ch) => {
    if (!glyphCache.has(ch)) {
      const cv = document.createElement('canvas')
      cv.width = 64
      cv.height = 64
      const g2 = cv.getContext('2d')
      g2.fillStyle = '#0d0a06'
      g2.fillRect(0, 0, 64, 64)
      g2.fillStyle = '#f0d79e'
      g2.font = 'bold 44px "Courier New", monospace'
      g2.textAlign = 'center'
      g2.textBaseline = 'middle'
      g2.fillText(ch, 32, 34)
      const tex = new THREE.CanvasTexture(cv)
      tex.colorSpace = THREE.SRGBColorSpace
      glyphCache.set(ch, new THREE.MeshBasicMaterial({ map: tex }))
    }
    return glyphCache.get(ch)
  }

  // 两端 26 齿拨轮：真机靠手指拨动它上弦
  // 机械外观参考 jeehoonyu/enigma-machine（MIT）的鼓身与拨轮做法，几何为本项目自行重建
  const thumbGeo = new THREE.CylinderGeometry(ROTOR_R + 0.1, ROTOR_R + 0.1, 0.15, 26, 1, false)
  thumbGeo.rotateZ(Math.PI / 2)
  const thumbMat = new THREE.MeshStandardMaterial({
    color: 0x9b9481,
    metalness: 0.9,
    roughness: 0.4,
    flatShading: true,
  })

  props.rotors.forEach((name, i) => {
    const group = new THREE.Group()
    group.position.set(rotorBaseX(i), ROTOR_Y, ROTOR_Z)
    root.add(group)

    for (const dx of [-ROTOR_H / 2, ROTOR_H / 2]) {
      const ring = new THREE.Mesh(drumRingGeo, brassMat)
      ring.position.x = dx
      group.add(ring)
    }
    for (let k = 0; k < 8; k++) {
      const a = (k / 8) * Math.PI * 2
      const rib = new THREE.Mesh(drumRibGeo, brassMat)
      rib.position.set(0, Math.cos(a) * ROTOR_R, Math.sin(a) * ROTOR_R)
      rib.rotation.x = -a
      group.add(rib)
    }
    for (let k = 0; k < 26; k++) {
      const a = k * STEP
      const stud = new THREE.Mesh(studGeo, studMat)
      stud.position.set(0, (ROTOR_R + 0.012) * Math.cos(a), (ROTOR_R + 0.012) * Math.sin(a))
      stud.rotation.x = a
      group.add(stud)
    }
    group.add(new THREE.Mesh(hubGeo, steelMat))
    for (let k = 0; k < 26; k++) {
      const a = k * STEP
      const glyph = new THREE.Mesh(glyphGeo, glyphMat(ALPHA[k]))
      glyph.position.set(
        ROTOR_H / 2 - 0.17,
        (ROTOR_R + 0.022) * Math.cos(a),
        (ROTOR_R + 0.022) * Math.sin(a),
      )
      glyph.rotation.x = a - Math.PI / 2
      group.add(glyph)
    }
    for (const dx of [-(ROTOR_H / 2 + 0.085), ROTOR_H / 2 + 0.085]) {
      const wheel = new THREE.Mesh(thumbGeo, thumbMat)
      wheel.position.x = dx
      group.add(wheel)
    }
    const inner = buildRotorWires(name)
    if (inner) group.add(inner)

    const startAngle = -(ALPHA.indexOf(props.positions[i] || 'A') * STEP)
    group.rotation.x = startAngle

    const label = new THREE.Sprite(
      new THREE.SpriteMaterial({ map: windowTexture(name, props.positions[i] || 'A'), depthTest: true }),
    )
    label.scale.set(0.3, 0.38, 1)
    label.position.set(rotorBaseX(i), ROTOR_Y - 0.34, ROTOR_Z + 0.62)
    root.add(label)

    const partId = `rotor-${i}`
    registerPart({
      id: partId,
      kind: 'rotor',
      index: i,
      group,
      dir: [0, 1, 0],
      travel: 1.15,
      labels: [{ sprite: label, local: new THREE.Vector3(0, -0.34, 0.62) }],
    })
    rotorParts.push({ group, target: startAngle, name, label, index: i })
  })

  /* --- 部件：反射器 --- */
  const reflGroup = new THREE.Group()
  reflGroup.position.set(REFLECTOR_X, ROTOR_Y, ROTOR_Z)
  root.add(reflGroup)

  const discGeo = new THREE.CylinderGeometry(0.42, 0.42, 0.16, 26)
  discGeo.rotateZ(Math.PI / 2)
  reflGroup.add(new THREE.Mesh(discGeo, steelMat))

  const dotGeo = new THREE.CylinderGeometry(0.028, 0.028, 0.03, 8)
  dotGeo.rotateZ(Math.PI / 2)
  for (let k = 0; k < 26; k++) {
    const a = k * STEP
    const dot = new THREE.Mesh(dotGeo, brassMat)
    dot.position.set(0.085, 0.36 * Math.cos(a), 0.36 * Math.sin(a))
    reflGroup.add(dot)
  }

  const ringGeo = new THREE.TorusGeometry(0.42, 0.018, 8, 40)
  ringGeo.rotateY(Math.PI / 2)
  const ring = new THREE.Mesh(ringGeo, brassMat)
  ring.position.x = 0.08
  reflGroup.add(ring)

  const reflLabel = new THREE.Sprite(
    new THREE.SpriteMaterial({ map: windowTexture(props.reflector, '↺'), depthTest: true }),
  )
  reflLabel.scale.set(0.3, 0.38, 1)
  reflLabel.position.set(REFLECTOR_X, ROTOR_Y - 0.34, ROTOR_Z + 0.62)
  root.add(reflLabel)

  registerPart({
    id: 'reflector',
    kind: 'reflector',
    group: reflGroup,
    dir: [-0.55, 1, 0],
    travel: 1.5,
    labels: [{ sprite: reflLabel, local: new THREE.Vector3(0, -0.34, 0.62) }],
  })

  /* --- 部件：盖板（后缘铰链，可掀开） --- */
  const coverGroup = new THREE.Group()
  coverGroup.position.set(0, 2.06, -1.48)
  root.add(coverGroup)
  const glass = new THREE.MeshPhysicalMaterial({
    color: 0x86b3cf,
    metalness: 0.05,
    roughness: 0.34,
    transparent: true,
    opacity: 0.1,
    side: THREE.DoubleSide,
  })
  const coverTopGeo = new THREE.BoxGeometry(4.0, 0.06, 1.5)
  const coverTop = new THREE.Mesh(coverTopGeo, glass)
  coverTop.position.set(0, 0, 0.7)
  // 玻璃不可拾取，否则从上方点转子会先命中盖板
  coverTop.raycast = () => {}
  coverGroup.add(coverTop)

  const coverEdges = new THREE.LineSegments(
    new THREE.EdgesGeometry(coverTopGeo),
    new THREE.LineBasicMaterial({ color: 0xd2a24c, transparent: true, opacity: 0.45 }),
  )
  coverEdges.position.copy(coverTop.position)
  coverGroup.add(coverEdges)

  const postGeo2 = new THREE.CylinderGeometry(0.028, 0.028, 0.54, 10)
  for (const xx of [-1.94, 1.94]) {
    for (const zz of [0, 1.4]) {
      const p = new THREE.Mesh(postGeo2, brassMat)
      p.position.set(xx, -0.26, zz)
      coverGroup.add(p)
    }
  }
  registerPart({ id: 'cover', kind: 'cover', group: coverGroup, dir: [0, 1, -0.4], travel: 2.3 })
  const coverPart = parts.get('cover')
  coverPart.hinge = true
  coverPart.openT = 0
  coverPart.openTarget = 0

  pathGroup = new THREE.Group()
  root.add(pathGroup)

  // 机内 26 路线束：插线板 / 转子之间 / 反射器（用带粗细的线，才看得清）
  harnessMat = new LineMaterial({
    color: 0xc9a872,
    linewidth: 1.5,
    transparent: true,
    opacity: 0.26,
  })
  harnessMat.resolution.set(
    host.value.clientWidth || w,
    host.value.clientHeight || h,
  )
  harness = new LineSegments2(new LineSegmentsGeometry(), harnessMat)
  harness.raycast = () => {}
  root.add(harness)
  updateHarness()

  // 转子角度同步
  rotorParts.forEach((r, i) => {
    const base = -(ALPHA.indexOf(props.positions[i] || 'A') * STEP)
    r.group.rotation.x = base
    r.target = base
  })
  parts.forEach((p) => {
    p.group.position.copy(p.base)
  })
}

/* ---------------- 拆解 ---------------- */
function placeParts() {
  for (const p of parts.values()) {
    p.group.position.copy(p.base).addScaledVector(p.dir, p.offset)
    for (const l of p.labels) {
      l.sprite.position.copy(p.base).addScaledVector(p.dir, p.offset).add(l.local)
    }
  }
}

function updateParts(dt) {
  let moved = false
  for (const p of parts.values()) {
    if (Math.abs(p.offset - p.target) > 1e-4) {
      p.offset += (p.target - p.offset) * Math.min(1, dt * 7)
      moved = true
    } else {
      p.offset = p.target
    }
    if (p.hinge) {
      if (Math.abs(p.openT - p.openTarget) > 1e-4) {
        p.openT += (p.openTarget - p.openT) * Math.min(1, dt * 5)
        moved = true
      } else {
        p.openT = p.openTarget
      }
      p.group.rotation.x = -p.openT * 2.05
    }
  }
  placeParts()
  if (moved) {
    updateHarness()
    pathDirty = true
    const now = performance.now()
    if (now - lastPathRebuild > 50) {
      lastPathRebuild = now
      pathDirty = false
      rebuildPaths()
    }
  } else if (pathDirty) {
    pathDirty = false
    rebuildPaths()
  }
}

function boxAtTargets() {
  const saved = new Map()
  parts.forEach((p) => {
    saved.set(p.id, p.offset)
    p.offset = p.target
  })
  placeParts()
  const box = new THREE.Box3()
  parts.forEach((p) => box.expandByObject(p.group))
  parts.forEach((p) => {
    p.offset = saved.get(p.id)
  })
  placeParts()
  return box
}

function frameBox(box) {
  if (!camera || !controls || box.isEmpty()) return
  const size = box.getSize(new THREE.Vector3())
  const center = box.getCenter(new THREE.Vector3())
  const maxDim = Math.max(size.x, size.y, size.z)
  const dist = Math.max(4.6, (maxDim / 2 / Math.tan((camera.fov * Math.PI) / 360)) * 1.5)
  const dir = camera.position.clone().sub(controls.target).normalize()
  controls.target.copy(center)
  controls.target.y -= size.y * 0.06
  camera.position.copy(controls.target).addScaledVector(dir, dist)
  controls.update()
}

function explodeAll() {
  parts.forEach((p) => {
    p.target = p.travel
  })
  frameBox(boxAtTargets())
}

function collapseAll() {
  parts.forEach((p) => {
    p.target = 0
  })
  frameBox(boxAtTargets())
}

function resetParts() {
  parts.forEach((p) => {
    p.offset = 0
    p.target = 0
  })
}

function partOffset(id) {
  const p = parts.get(id)
  return p ? p.offset : 0
}

/* ---------------- 位置同步（转子步进 / 标签） ---------------- */
function wrapAngle(x) {
  return ((((x + Math.PI) % (Math.PI * 2)) + Math.PI * 2) % (Math.PI * 2)) - Math.PI
}

function syncPositions(instant) {
  rotorParts.forEach((r, i) => {
    const letter = props.positions[i] || 'A'
    const base = -ALPHA.indexOf(letter) * STEP
    if (instant) {
      r.group.rotation.x = base
      r.target = base
    } else {
      r.target = r.group.rotation.x + wrapAngle(base - r.group.rotation.x)
    }
    if (r.label) {
      r.label.material.map = windowTexture(r.name, letter)
      r.label.material.needsUpdate = true
    }
  })
  const refl = parts.get('reflector')
  if (refl && refl.labels[0]) {
    const s = refl.labels[0].sprite
    const tex = windowTexture(props.reflector, '↺')
    if (s.material.map !== tex) {
      s.material.map = tex
      s.material.needsUpdate = true
    }
  }
}

/* ---------------- 信号路径 ---------------- */
const v3 = (x, y, z) => new THREE.Vector3(x, y, z)

function partPos(id) {
  const p = parts.get(id)
  return p ? p.group.position.clone() : v3(0, 0, 0)
}

/* ---------------- 机内线束 ---------------- */
function harnessVertices() {
  const out = []
  const cable = (p1, p2, sag) => {
    let prev = p1.clone()
    for (let s = 1; s <= 4; s++) {
      const t = s / 4
      const p = p1.clone().lerp(p2, t)
      p.y -= Math.sin(Math.PI * t) * sag
      out.push(prev.x, prev.y, prev.z, p.x, p.y, p.z)
      prev = p
    }
  }
  const n = props.rotors.length
  const rotorFace = (i, k, side) => {
    const c = partPos(`rotor-${i}`)
    const a = k * STEP
    return v3(
      c.x + (side === 'right' ? ROTOR_H / 2 : -ROTOR_H / 2),
      c.y + Math.cos(a) * ROTOR_R * 0.84,
      c.z + Math.sin(a) * ROTOR_R * 0.84,
    )
  }
  const plugBack = (k) => {
    const { x, y } = plugXZ(ALPHA[k])
    return partPos('plugboard').add(v3(x, y, PLUG_Z - 0.07))
  }
  const reflFace = (k) => {
    const c = partPos('reflector')
    const a = k * STEP
    return v3(c.x + 0.085, c.y + Math.cos(a) * 0.38, c.z + Math.sin(a) * 0.38)
  }
  for (let k = 0; k < 26; k++) {
    cable(plugBack(k), rotorFace(n - 1, k, 'right'), 0.14)
    for (let i = n - 1; i > 0; i--) cable(rotorFace(i, k, 'left'), rotorFace(i - 1, k, 'right'), 0.08)
    cable(rotorFace(0, k, 'left'), reflFace(k), 0.08)
  }
  return out
}

function updateHarness() {
  if (!harness) return
  const arr = harnessVertices()
  harness.geometry.setPositions(arr)
  harness.geometry.computeBoundingSphere()
}

function keyPoint(letter) {
  const { x, z } = keyXZ(letter)
  return partPos('keyboard').add(v3(x, DECK_TOP + 0.14, z))
}

function lampPoint(letter) {
  const { x, z } = lampXZ(letter)
  return partPos('lampboard').add(v3(x, DECK_TOP + 0.1, z))
}

function plugPoint(letter) {
  const { x, y } = plugXZ(letter)
  return partPos('plugboard').add(v3(x, y, PLUG_Z + 0.06))
}

function rotorSurface(i, letter, side, positions) {
  const k = ALPHA.indexOf(letter)
  const w = ALPHA.indexOf((positions && positions[i]) || props.positions[i] || 'A')
  const a = (k - w) * STEP
  const c = partPos(`rotor-${i}`)
  return v3(
    c.x + (side === 'right' ? ROTOR_H / 2 : -ROTOR_H / 2),
    c.y + Math.cos(a) * ROTOR_R * 0.97,
    c.z + Math.sin(a) * ROTOR_R * 0.97,
  )
}

function reflectorPoint(letter, dx) {
  const a = ALPHA.indexOf(letter) * STEP
  const c = partPos('reflector')
  return v3(c.x + dx, c.y + Math.cos(a) * 0.4, c.z + Math.sin(a) * 0.4)
}

function clearPath() {
  if (pathGroup) {
    while (pathGroup.children.length) {
      const child = pathGroup.children.pop()
      if (child.geometry) child.geometry.dispose()
      if (child.material) child.material.dispose()
    }
  }
  pathObj = null
  paths = []
  pathDots = null
  pathSeq = 0
  if (pulse) pulse.visible = false
  pulseTrail.forEach((m) => {
    m.visible = false
  })
}

function polylineFor(data) {
  const segs = data.path || []
  const posAfter = data.positions_after || props.positions
  const pts = []
  const push = (v) => {
    const last = pts[pts.length - 1]
    if (last && last.distanceTo(v) < 0.006) return pts.length - 1
    pts.push(v)
    return pts.length - 1
  }

  push(keyPoint(data.input))
  const ranges = []

  for (const seg of segs) {
    let a
    let b
    if (seg.module === 'plugboard') {
      a = push(plugPoint(seg.input))
      b = push(plugPoint(seg.output))
    } else if (seg.module === 'rotor') {
      const i = slotIndex(seg.slot)
      const pIn = rotorSurface(i, seg.input, 'right', posAfter)
      const pOut = rotorSurface(i, seg.output, 'left', posAfter)
      a = push(pIn)
      const center = partPos(`rotor-${i}`)
      for (let k = 1; k <= 3; k++) {
        const p = pIn.clone().lerp(pOut, k / 4)
        p.y = center.y + (p.y - center.y) * 0.5
        p.z = center.z + (p.z - center.z) * 0.5
        push(p)
      }
      b = push(pOut)
    } else if (seg.module === 'reflector') {
      const a1 = ALPHA.indexOf(seg.input) * STEP
      const a2 = ALPHA.indexOf(seg.output) * STEP
      const am = (a1 + a2) / 2
      const c = partPos('reflector')
      a = push(reflectorPoint(seg.input, 0.09))
      push(v3(c.x - 0.03, c.y + Math.cos(am) * 0.26, c.z + Math.sin(am) * 0.26))
      b = push(reflectorPoint(seg.output, 0.09))
    } else if (seg.module === 'lampboard') {
      a = push(lampPoint(seg.output))
      b = a
    } else {
      a = b = pts.length ? pts.length - 1 : 0
    }
    ranges.push([a, b])
  }

  return { pts, ranges }
}

function samplePositions(curve) {
  const SAMP = 130
  const arr = []
  let prevP = curve.getPoint(0)
  for (let i = 1; i <= SAMP; i++) {
    const p = curve.getPoint(i / SAMP)
    arr.push(prevP.x, prevP.y, prevP.z, p.x, p.y, p.z)
    prevP = p
  }
  return arr
}

function renderDots(pts) {
  if (pathDots) {
    pathGroup.remove(pathDots)
    pathDots.children.forEach((d) => d.geometry.dispose())
    pathDots = null
  }
  pathDots = new THREE.Group()
  const dotGeo = new THREE.SphereGeometry(0.046, 12, 12)
  const dotMat = new THREE.MeshBasicMaterial({
    color: 0xffe9b8,
    transparent: true,
    opacity: 0.9,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
  })
  for (const p of pts) {
    const d = new THREE.Mesh(dotGeo, dotMat)
    d.position.copy(p)
    pathDots.add(d)
  }
  pathGroup.add(pathDots)
}

// 部件被掀开 / 拖走时，已保留的走线跟着重新贴合
function rebuildPaths() {
  if (!paths.length) return
  for (const e of paths) {
    if (!e.data) continue
    const { pts, ranges } = polylineFor(e.data)
    if (pts.length < 2) continue
    e.curve = new THREE.CatmullRomCurve3(pts, false, 'catmullrom', 0.5)
    e.ranges = ranges
    e.n = pts.length
    e.obj.geometry.setPositions(samplePositions(e.curve))
    e.obj.geometry.computeBoundingSphere()
    if (e === pathObj) renderDots(pts)
  }
}

function buildPath(data) {
  if (!data || !data.path || !data.path.length) return

  const { pts, ranges } = polylineFor(data)
  if (pts.length < 2) return

  const curve = new THREE.CatmullRomCurve3(pts, false, 'catmullrom', 0.5)
  const n = pts.length

  // 采样成折线，用有粗细的线画；每条按键都保留下来
  const geo = new LineSegmentsGeometry()
  geo.setPositions(samplePositions(curve))
  const pathColor = PATH_COLORS[pathSeq % PATH_COLORS.length]
  pathSeq += 1
  const mat = new LineMaterial({
    color: pathColor,
    linewidth: 5.2,
    transparent: true,
    opacity: 0.9,
    depthTest: true,
    depthWrite: false,
  })
  mat.resolution.set(host.value.clientWidth || 800, host.value.clientHeight || 600)
  const lineObj = new LineSegments2(geo, mat)
  lineObj.raycast = () => {}
  pathGroup.add(lineObj)

  const entry = {
    data,
    curve,
    mat,
    obj: lineObj,
    ranges,
    segs: data.path,
    n,
    t: 0,
    playing: true,
    lastIdx: -2,
    duration: 1.9 + n * 0.035,
    output: data.output,
  }
  paths.push(entry)

  // 只留最近 8 条，越新越粗越亮
  while (paths.length > 8) {
    const old = paths.shift()
    pathGroup.remove(old.obj)
    old.obj.geometry.dispose()
    old.mat.dispose()
  }
  paths.forEach((e, i) => {
    const rank = paths.length - 1 - i
    e.mat.linewidth = Math.max(1.3, 5.2 - rank * 0.95)
    e.mat.opacity = Math.max(0.42, 0.9 - rank * 0.06)
    e.playing = rank === 0
    e.t = rank === 0 ? 0 : 1
  })

  // 连接点光点只画最新一条，避免叠成一团
  renderDots(pts)

  pathObj = entry
  pulse.visible = true
  pulse.position.copy(curve.getPoint(0))

  Object.values(lampMats).forEach((m) => {
    m.emissive.setHex(0x000000)
    m.emissiveIntensity = 0
  })
  Object.values(lampGlows).forEach((s) => {
    s.visible = false
  })
}

function updatePulse(dt) {
  if (!pathObj || !pulse) return
  if (pathObj.playing) pathObj.t = Math.min(1, pathObj.t + dt / pathObj.duration)
  const t = pathObj.t
  pulse.position.copy(pathObj.curve.getPoint(t))
  pulseTrail.forEach((m, i) => {
    const tt = t - (i + 1) * 0.014
    if (tt <= 0) {
      m.visible = false
      return
    }
    m.visible = true
    m.position.copy(pathObj.curve.getPoint(tt))
  })

  const denom = Math.max(1, pathObj.n - 1)
  let idx = -1
  for (let i = 0; i < pathObj.ranges.length; i++) {
    const [a, b] = pathObj.ranges[i]
    if (t >= a / denom - 1e-6 && t <= b / denom + 1e-6) {
      idx = i
      break
    }
  }
  if (idx < 0 && t > 0.999) idx = pathObj.ranges.length - 1
  if (idx !== pathObj.lastIdx) {
    pathObj.lastIdx = idx
    emit('segment', idx)
  }
  if (pathObj.playing && t >= 1) {
    pathObj.playing = false
    lightLamp(pathObj.output)
    emit('done', pathObj.output)
  }
}

function lightLamp(letter) {
  const m = lampMats[letter]
  if (!m) return
  m.emissive.setHex(0xff9e2c)
  m.emissiveIntensity = 2.2
  if (lampGlows[letter]) lampGlows[letter].visible = true
}

function flashKey(letter) {
  const m = keyMats[letter]
  if (!m) return
  m.emissive.setHex(0xffb347)
  m.emissiveIntensity = 1.5
  if (m._timer) clearTimeout(m._timer)
  m._timer = setTimeout(() => {
    m.emissive.setHex(0x000000)
    m.emissiveIntensity = 0
  }, 260)
}

/* ---------------- 拾取 / 拖拽拆解 ---------------- */
let active = null

function ndc(e) {
  const rect = renderer.domElement.getBoundingClientRect()
  pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1
  pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1
  return rect
}

function pick(e) {
  ndc(e)
  raycaster.setFromCamera(pointer, camera)
  const hits = raycaster.intersectObjects([...partPickables], true)
  if (!hits.length) return null
  const obj = hits[0].object
  if (obj.userData.letter) return { type: 'key', letter: obj.userData.letter, object: obj }
  let node = obj
  while (node && !node.userData.partId) node = node.parent
  if (node) return { type: 'part', id: node.userData.partId }
  return null
}

function toScreen(v) {
  const p = v.clone().project(camera)
  return { x: (p.x * 0.5 + 0.5) * window.innerWidth, y: (-p.y * 0.5 + 0.5) * window.innerHeight }
}

function onPointerDown(e) {
  const hit = pick(e)
  active = {
    hit,
    startX: e.clientX,
    startY: e.clientY,
    moved: false,
    mode: 'idle',
    camPos: camera.position.clone(),
    camTarget: controls.target.clone(),
  }
  if (hit && hit.type === 'part') {
    const part = parts.get(hit.id)
    if (part) {
      renderer.domElement.style.cursor = 'grab'
    }
  }
}

function beginPartDrag(e) {
  const hit = active.hit
  const part = parts.get(hit.id)
  if (!part) return false
  active.mode = 'part'
  // 把刚才手感阈值内的相机抖动回滚，避免拖动时视角跑偏
  camera.position.copy(active.camPos)
  controls.target.copy(active.camTarget)
  controls.enabled = false
  controls.update()

  const p0 = part.group.position.clone()
  const s1 = toScreen(p0)
  const s2 = toScreen(p0.clone().addScaledVector(part.dir, 0.5))
  const dir2 = new THREE.Vector2(s2.x - s1.x, s2.y - s1.y)
  if (dir2.lengthSq() < 1e-4) dir2.set(0, -1)
  dir2.normalize()

  const dist = camera.position.distanceTo(p0)
  const worldPerPx = (2 * Math.tan((camera.fov * Math.PI) / 360) * dist) / renderer.domElement.clientHeight

  active.part = part
  active.screenDir = dir2
  active.startOffset = part.offset
  active.unitPerPx = worldPerPx * 1.15
  renderer.domElement.style.cursor = 'grabbing'
  return true
}

function onPointerMove(e) {
  if (!active) {
    const hit = pick(e)
    if (renderer) {
      renderer.domElement.style.cursor = hit ? (hit.type === 'key' ? 'pointer' : 'grab') : 'grab'
    }
    if (hoverBox) {
      if (hit && hit.type === 'part') {
        const part = parts.get(hit.id)
        hoverBox.setFromObject(part.group)
        hoverBox.visible = true
      } else {
        hoverBox.visible = false
      }
    }
    return
  }

  const dx = e.clientX - active.startX
  const dy = e.clientY - active.startY
  if (!active.moved && Math.hypot(dx, dy) > 5) {
    active.moved = true
    if (active.hit && active.hit.type === 'part') beginPartDrag(e)
  }
  if (active.mode === 'part' && active.part) {
    const along = dx * active.screenDir.x + dy * active.screenDir.y
    const next = Math.min(
      active.part.travel,
      Math.max(0, active.startOffset + along * active.unitPerPx),
    )
    active.part.offset = next
    active.part.target = next
  }
}

function onPointerUp(e) {
  if (!active) return
  const wasPart = active.mode === 'part'
  const moved = active.moved
  const hit = active.hit
  active = null
  controls.enabled = true
  if (renderer) renderer.domElement.style.cursor = 'grab'
  if (moved) return
  if (!hit) return
  if (hit.type === 'key') {
    flashKey(hit.letter)
    emit('key', hit.letter)
  } else if (hit.type === 'part') {
    if (hit.id === 'cover') toggleCover()
    else emit('inspect', hit.id)
  }
  void wasPart
}

function toggleCover(force) {
  const p = parts.get('cover')
  if (!p || !p.hinge) return
  if (typeof force === 'boolean') p.openTarget = force ? 1 : 0
  else p.openTarget = p.openTarget > 0.5 ? 0 : 1
  emit('cover', p.openTarget > 0.5)
}

function onDoubleClick(e) {
  const hit = pick(e)
  if (hit && hit.type === 'part') {
    const part = parts.get(hit.id)
    if (part) part.target = 0
  }
}

function onKeyDown(e) {
  if (e.ctrlKey || e.metaKey || e.altKey) return
  const tag = (e.target && e.target.tagName) || ''
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return
  if (e.key && /^[a-zA-Z]$/.test(e.key)) {
    e.preventDefault()
    flashKey(e.key.toUpperCase())
    emit('key', e.key.toUpperCase())
  }
}

/* ---------------- 初始化 ---------------- */
function initThree() {
  const rect = host.value.getBoundingClientRect()
  const w = Math.max(320, rect.width)
  const h = Math.max(320, rect.height)

  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
  renderer.setSize(w, h)
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.toneMappingExposure = 0.98
  renderer.outputColorSpace = THREE.SRGBColorSpace
  host.value.appendChild(renderer.domElement)

  scene = new THREE.Scene()
  scene.fog = new THREE.Fog(0x0c1014, 14, 32)

  camera = new THREE.PerspectiveCamera(40, w / h, 0.1, 100)
  camera.position.set(2.6, 3.4, 6.0)

  controls = new OrbitControls(camera, renderer.domElement)
  controls.target.set(0, 1.15, -0.05)
  controls.enableDamping = true
  controls.dampingFactor = 0.08
  controls.minDistance = 2.6
  controls.maxDistance = 16
  controls.maxPolarAngle = Math.PI * 0.495
  controls.autoRotateSpeed = 0.6
  controls.update()

  const pmrem = new THREE.PMREMGenerator(renderer)
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.05).texture
  if ('environmentIntensity' in scene) scene.environmentIntensity = 0.38

  scene.add(new THREE.HemisphereLight(0x9fb8d0, 0x0a0d10, 1.2))
  const key = new THREE.DirectionalLight(0xfff1d6, 1.7)
  key.position.set(5, 9, 6)
  scene.add(key)
  const fill = new THREE.DirectionalLight(0x9dc4ff, 0.9)
  fill.position.set(-6, 4, -5)
  scene.add(fill)
  const warm = new THREE.PointLight(0xffc861, 11, 10, 2)
  warm.position.set(0, 2.5, 2.1)
  scene.add(warm)

  const ground = new THREE.Mesh(
    new THREE.CircleGeometry(9, 64),
    new THREE.MeshStandardMaterial({ color: 0x0a0e12, roughness: 0.92, metalness: 0.2 }),
  )
  ground.rotation.x = -Math.PI / 2
  scene.add(ground)

  const grid = new THREE.PolarGridHelper(8, 8, 5, 64, 0x26363f, 0x17222a)
  grid.material.transparent = true
  grid.material.opacity = 0.55
  grid.position.y = 0.003
  scene.add(grid)

  raycaster = new THREE.Raycaster()
  pointer = new THREE.Vector2()

  pulse = new THREE.Mesh(
    new THREE.SphereGeometry(0.072, 16, 16),
    new THREE.MeshBasicMaterial({ color: 0xfff4d4 }),
  )
  pulse.visible = false
  pulse.add(new THREE.PointLight(0xffc861, 7, 4, 2))
  scene.add(pulse)

  // 电流尾迹：跟着脉冲往前走，看得出方向
  pulseTrail = []
  for (let i = 0; i < 6; i++) {
    const m = new THREE.Mesh(
      new THREE.SphereGeometry(0.052 - i * 0.005, 10, 10),
      new THREE.MeshBasicMaterial({
        color: 0xffc861,
        transparent: true,
        opacity: 0.7 - i * 0.09,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      }),
    )
    m.visible = false
    scene.add(m)
    pulseTrail.push(m)
  }

  hoverBox = new THREE.BoxHelper(new THREE.Object3D(), 0xd2a24c)
  hoverBox.material.transparent = true
  hoverBox.material.opacity = 0.55
  hoverBox.visible = false
  scene.add(hoverBox)

  build()
  syncPositions(true)

  const dom = renderer.domElement
  dom.addEventListener('pointerdown', onPointerDown)
  dom.addEventListener('pointermove', onPointerMove)
  dom.addEventListener('pointerup', onPointerUp)
  dom.addEventListener('dblclick', onDoubleClick)
  dom.style.cursor = 'grab'
  window.addEventListener('keydown', onKeyDown)

  resizeObserver = new ResizeObserver(() => {
    if (!renderer || !host.value) return
    const r = host.value.getBoundingClientRect()
    if (!r.width || !r.height) return
    camera.aspect = r.width / r.height
    camera.updateProjectionMatrix()
    renderer.setSize(r.width, r.height)
    if (harnessMat) harnessMat.resolution.set(r.width, r.height)
    paths.forEach((p) => p.mat.resolution.set(r.width, r.height))
  })
  resizeObserver.observe(host.value)

  clock = new THREE.Clock()
  tick()
}

function tick() {
  rafId = requestAnimationFrame(tick)
  const dt = Math.min(0.06, clock.getDelta())

  for (const r of rotorParts) {
    const diff = r.target - r.group.rotation.x
    if (Math.abs(diff) > 1e-4) r.group.rotation.x += diff * Math.min(1, dt * 11)
  }

  updateParts(dt)

  controls.autoRotate = !!props.autoRotate
  controls.update()

  updatePulse(dt)
  if (pathObj && pathObj.mat) {
    pathObj.mat.opacity = 0.78 + 0.12 * Math.sin(performance.now() * 0.005)
  }
  if (hoverBox && hoverBox.visible && hoverBox.object) {
    hoverBox.update()
  }

  renderer.render(scene, camera)
}

function fitView() {
  if (!camera || !controls) return
  camera.position.set(2.6, 3.4, 6.0)
  controls.target.set(0, 1.15, -0.05)
  controls.update()
  frameBox(boxAtTargets())
}

defineExpose({
  fitView,
  explodeAll,
  collapseAll,
  resetParts,
  partOffset,
  toggleCover,
  isCoverOpen: () => (parts.get('cover')?.openTarget || 0) > 0.5,
})

onMounted(() => {
  try {
    initThree()
  } catch (e) {
    console.error(e)
    error.value = e.message || 'WebGL 初始化失败'
  }
})

onBeforeUnmount(() => {
  cancelAnimationFrame(rafId)
  if (resizeObserver) resizeObserver.disconnect()
  window.removeEventListener('keydown', onKeyDown)
  if (renderer) {
    const dom = renderer.domElement
    dom.removeEventListener('pointerdown', onPointerDown)
    dom.removeEventListener('pointermove', onPointerMove)
    dom.removeEventListener('pointerup', onPointerUp)
    dom.removeEventListener('dblclick', onDoubleClick)
    if (dom.parentNode) dom.parentNode.removeChild(dom)
    renderer.dispose()
  }
  if (controls) controls.dispose()
  clearPath()
})

watch(
  () => props.rotors.join(','),
  () => {
    if (!scene) return
    clearPath()
    build()
  },
)

watch(
  () => props.positions.join(''),
  () => {
    if (!scene) return
    syncPositions(false)
  },
)

watch(
  () => props.reflector,
  () => {
    if (!scene) return
    syncPositions(true)
  },
)

watch(
  () => props.pathData,
  (data) => {
    if (!scene) return
    if (!data) clearPath()
    else buildPath(data)
  },
)
</script>

<template>
  <div class="stage-host" ref="host">
    <div v-if="error" class="stage-error">
      <strong>3D 场景无法初始化</strong>
      <span>{{ error }}</span>
    </div>
  </div>
</template>

<style scoped>
.stage-host {
  position: absolute;
  inset: 0;
  background:
    radial-gradient(760px 380px at 50% 10%, rgba(210, 162, 76, 0.1), transparent 68%),
    radial-gradient(1000px 480px at 18% 92%, rgba(96, 165, 250, 0.06), transparent 70%),
    #0a0e12;
}

.stage-host :deep(canvas) {
  display: block;
  width: 100% !important;
  height: 100% !important;
}

.stage-error {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
  align-items: center;
  justify-content: center;
  color: #f3b0b0;
  font-size: 13px;
}
</style>
