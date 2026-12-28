<script setup>
import { onMounted, onUnmounted } from 'vue'
import { KEY_ROWS } from '../constants'

const props = defineProps({
  disabled: { type: Boolean, default: false },
  pressed: { type: String, default: '' },
})

const emit = defineEmits(['press'])

function onKeydown(e) {
  if (props.disabled) return
  // 在输入框、文本域里打字时不要抢占按键
  const tag = e.target?.tagName
  if (tag === 'INPUT' || tag === 'TEXTAREA' || e.target?.isContentEditable) return
  const k = e.key.toUpperCase()
  if (k.length === 1 && k >= 'A' && k <= 'Z') {
    e.preventDefault()
    emit('press', k)
  } else if (e.key === 'Backspace') {
    e.preventDefault()
    emit('press', 'BACKSPACE')
  } else if (e.key === ' ') {
    e.preventDefault()
    emit('press', 'SPACE')
  }
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onUnmounted(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <div class="keyboard" :class="{ disabled }">
    <div v-for="(row, ri) in KEY_ROWS" :key="ri" class="key-row" :style="{ paddingLeft: ri * 16 + 'px' }">
      <button
        v-for="k in row"
        :key="k"
        class="key"
        :class="{ active: pressed === k }"
        :disabled="disabled"
        @click="emit('press', k)"
      >
        {{ k }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.keyboard {
  display: flex;
  flex-direction: column;
  gap: 7px;
  align-items: center;
  padding: 14px 10px;
  border-radius: 9px;
  background: linear-gradient(180deg, #1a222a, #141a20);
  border: 1px solid var(--line);
}

.keyboard.disabled {
  opacity: 0.55;
}

.key-row {
  display: flex;
  gap: 7px;
}

.key {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  padding: 0;
  font-family: var(--mono);
  font-size: 14px;
  font-weight: 600;
  color: #d7dee5;
  background: radial-gradient(circle at 50% 35%, #3a454f, #20272d);
  border: 1px solid #39454f;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.07);
  transition: all 0.1s;
}

.key:hover:not(:disabled) {
  background: radial-gradient(circle at 50% 35%, #47535e, #262e35);
  transform: translateY(-1px);
}

.key:active:not(:disabled),
.key.active {
  background: radial-gradient(circle at 50% 40%, #e2b45e, #b0822f);
  color: #1a1205;
  transform: translateY(1px);
  box-shadow: 0 0 14px rgba(210, 162, 76, 0.45);
}
</style>
