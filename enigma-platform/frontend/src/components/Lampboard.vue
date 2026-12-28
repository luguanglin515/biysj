<script setup>
import { KEY_ROWS } from '../constants'

defineProps({
  lit: { type: String, default: '' },
})
</script>

<template>
  <div class="lampboard">
    <div v-for="(row, ri) in KEY_ROWS" :key="ri" class="lamp-row" :style="{ paddingLeft: ri * 16 + 'px' }">
      <span
        v-for="k in row"
        :key="k"
        class="lamp"
        :class="{ on: lit === k }"
      >
        <span class="dot"></span>
        <span class="ch">{{ k }}</span>
      </span>
    </div>
  </div>
</template>

<style scoped>
.lampboard {
  display: flex;
  flex-direction: column;
  gap: 7px;
  align-items: center;
  padding: 14px 10px;
  border-radius: 9px;
  background: linear-gradient(180deg, #191f25, #12171c);
  border: 1px solid var(--line);
}

.lamp-row {
  display: flex;
  gap: 7px;
}

.lamp {
  width: 40px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
}

.dot {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: radial-gradient(circle at 50% 35%, #2a3238, #171c21);
  border: 1px solid #303a42;
  transition: all 0.14s;
}

.lamp.on .dot {
  background: radial-gradient(circle at 50% 40%, #ffe6a8, #e0a83c);
  border-color: #ffd98a;
  box-shadow: 0 0 18px rgba(255, 200, 90, 0.8), 0 0 44px rgba(255, 190, 70, 0.35);
}

.ch {
  font-family: var(--mono);
  font-size: 10px;
  color: var(--text-faint);
}

.lamp.on .ch {
  color: var(--amber);
}
</style>
