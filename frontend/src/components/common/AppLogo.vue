<script setup lang="ts">
defineProps<{
  size?: number;
  showText?: boolean;
}>();
</script>

<template>
  <div class="logo-wrapper" :style="{ '--logo-size': (size || 32) + 'px' }">
    <svg
      :width="size || 32"
      :height="size || 32"
      viewBox="0 0 120 120"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      class="logo-svg"
    >
      <defs>
        <linearGradient id="shieldGrad" x1="60" y1="8" x2="60" y2="112" gradientUnits="userSpaceOnUse">
          <stop stop-color="var(--color-primary)"/>
          <stop offset="1" stop-color="var(--color-primary-dark, #4F46E5)"/>
        </linearGradient>
        <linearGradient id="innerGrad" x1="60" y1="20" x2="60" y2="100" gradientUnits="userSpaceOnUse">
          <stop stop-color="var(--color-primary-light)" stop-opacity="0.5"/>
          <stop offset="1" stop-color="var(--color-primary)" stop-opacity="0.2"/>
        </linearGradient>
        <linearGradient id="accentGrad" x1="60" y1="36" x2="60" y2="90" gradientUnits="userSpaceOnUse">
          <stop stop-color="var(--color-accent)"/>
          <stop offset="1" stop-color="var(--color-accent-dark, #D97706)"/>
        </linearGradient>
        <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="2" result="coloredBlur"/>
          <feMerge>
            <feMergeNode in="coloredBlur"/>
            <feMergeNode in="SourceGraphic"/>
          </feMerge>
        </filter>
      </defs>
      <path
        d="M60 8L16 28V56C16 84.5 34.5 104.5 60 112C85.5 104.5 104 84.5 104 56V28L60 8Z"
        fill="url(#shieldGrad)"
      />
      <path
        d="M60 18L24 35V56C24 80 40 98 60 105C80 98 96 80 96 56V35L60 18Z"
        fill="url(#innerGrad)"
      />
      <path d="M42 40H78V88C78 92 74 96 70 96H50C46 96 42 92 42 88V40Z" fill="var(--color-bg-card)" opacity="0.95"/>
      <rect x="48" y="48" width="24" height="3" rx="1.5" fill="url(#accentGrad)"/>
      <rect x="48" y="55" width="20" height="2" rx="1" fill="var(--color-text-muted)" opacity="0.4"/>
      <rect x="48" y="60" width="24" height="2" rx="1" fill="var(--color-text-muted)" opacity="0.4"/>
      <rect x="48" y="65" width="18" height="2" rx="1" fill="var(--color-text-muted)" opacity="0.4"/>
      <rect x="48" y="70" width="22" height="2" rx="1" fill="var(--color-text-muted)" opacity="0.35"/>
      <rect x="48" y="75" width="16" height="2" rx="1" fill="var(--color-text-muted)" opacity="0.35"/>
      <circle cx="82" cy="80" r="14" fill="url(#accentGrad)" filter="url(#glow)" opacity="0.95"/>
      <path d="M76 80L80 84L88 76" stroke="var(--color-bg-card)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
      <circle cx="60" cy="18" r="3.5" fill="var(--color-accent)">
        <animate attributeName="opacity" values="0.5;1;0.5" dur="2s" repeatCount="indefinite"/>
      </circle>
    </svg>
    <span v-if="showText" class="logo-text">文契风控</span>
  </div>
</template>

<style scoped>
.logo-wrapper {
  display: flex;
  align-items: center;
  gap: 10px;
}

.logo-svg {
  flex-shrink: 0;
  filter: drop-shadow(0 3px 6px var(--color-shadow));
}

.logo-text {
  font-family: 'Noto Serif SC', 'Songti SC', serif;
  font-size: calc(var(--logo-size) * 0.58);
  font-weight: 700;
  background: linear-gradient(135deg, var(--color-text-primary), var(--color-primary));
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  letter-spacing: 0.08em;
  white-space: nowrap;
}
</style>
