<script setup lang="ts">
import { useAuthStore } from "@/stores/auth";
import { onMounted } from "vue";

const auth = useAuthStore();

// 首次加载时恢复会话（router guard 也会做，但这里作为 fallback）
onMounted(async () => {
  if (!auth.initialized) {
    await auth.loadProfile();
  }
});
</script>

<template>
  <router-view />
</template>
