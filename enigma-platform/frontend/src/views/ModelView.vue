<script setup>
// 3D 密码机整页内嵌（模型与渲染来自 neoneye/vibe-coding-lab，MIT License）
// 该页面自成一体：自带渲染器、控制器与密码机引擎，不依赖外部 CDN
</script>

<template>
  <div class="model-stage">
    <iframe
      class="model-frame"
      src="/enigma/index.html?v=zh6"
      title="Enigma 3D"
      allow="fullscreen"
    />
  </div>
</template>

<style scoped>
.model-stage {
  position: relative;
  width: 100%;
  height: calc(100vh - 62px);
  background: #0b0d10;
  overflow: hidden;
}

.model-frame {
  display: block;
  width: 100%;
  height: 100%;
  border: 0;
}
</style>
