<script setup lang="ts">
import { useThemeStore } from "@/stores/theme";
import { computed } from "vue";

const themeStore = useThemeStore();

const icon = computed(() => {
  const map: Record<string, string> = { ink: "🌙", dawn: "☀️", night: "🌑" };
  return map[themeStore.current] || "🎨";
});

const nextLabel = computed(() => {
  const map: Record<string, string> = { ink: "晨光", dawn: "暗夜", night: "墨契" };
  return map[themeStore.current] || "切换";
});
</script>

<template>
  <button class="theme-toggle" @click="themeStore.cycle()" :title="'切换到 ' + nextLabel">
    <span class="theme-toggle__icon">{{ icon }}</span>
    <span class="theme-toggle__label">{{ nextLabel }}</span>
  </button>
</template>

<style scoped>
.theme-toggle {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  border: 1px solid var(--color-sidebar-border);
  border-radius: var(--radius-md);
  background: var(--color-bg-sidebar-hover);
  color: var(--color-text-sidebar);
  cursor: pointer;
  font-size: 13px;
  font-family: inherit;
  transition: all 0.2s;
  width: 100%;
}

.theme-toggle:hover {
  background: var(--color-bg-sidebar-active);
  color: var(--color-text-sidebar-active);
  border-color: var(--color-accent);
}

.theme-toggle__icon {
  font-size: 16px;
  line-height: 1;
}

.theme-toggle__label {
  font-weight: 500;
}
</style>
