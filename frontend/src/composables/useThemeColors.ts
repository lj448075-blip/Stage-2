import { ref, onMounted, onUnmounted } from "vue";

const themeColors = ref<Record<string, string>>({});

function getThemeColors(): Record<string, string> {
  const styles = getComputedStyle(document.documentElement);
  return {
    primary: styles.getPropertyValue("--color-primary").trim() || "#1B2838",
    primaryLight: styles.getPropertyValue("--color-primary-light").trim() || "#2D4056",
    primaryLighter: styles.getPropertyValue("--color-primary-lighter").trim() || "#3D5570",
    accent: styles.getPropertyValue("--color-accent").trim() || "#C8A96E",
    accentHover: styles.getPropertyValue("--color-accent-hover").trim() || "#D4B87E",
    accentLight: styles.getPropertyValue("--color-accent-light").trim() || "rgba(200, 169, 110, 0.12)",
    bgPage: styles.getPropertyValue("--color-bg-page").trim() || "#FAFAF7",
    bgCard: styles.getPropertyValue("--color-bg-card").trim() || "#FFFFFF",
    textPrimary: styles.getPropertyValue("--color-text-primary").trim() || "#2D3748",
    textSecondary: styles.getPropertyValue("--color-text-secondary").trim() || "#718096",
    textMuted: styles.getPropertyValue("--color-text-muted").trim() || "#A0AEC0",
    border: styles.getPropertyValue("--color-border").trim() || "#E8E5DE",
    borderLight: styles.getPropertyValue("--color-border-light").trim() || "#F0EDE6",
    danger: styles.getPropertyValue("--color-danger").trim() || "#E53E3E",
    warning: styles.getPropertyValue("--color-warning").trim() || "#DD6B20",
    success: styles.getPropertyValue("--color-success").trim() || "#38A169",
    info: styles.getPropertyValue("--color-info").trim() || "#3182CE",
  };
}

let observer: MutationObserver | null = null;
let listeners: (() => void)[] = [];

function ensureObserver() {
  if (observer) return;
  observer = new MutationObserver(() => {
    themeColors.value = getThemeColors();
    listeners.forEach((fn) => fn());
  });
  observer.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["data-theme"],
  });
}

export function useThemeColors() {
  onMounted(() => {
    themeColors.value = getThemeColors();
    ensureObserver();
  });

  function onThemeChange(fn: () => void) {
    listeners.push(fn);
    return () => {
      listeners = listeners.filter((l) => l !== fn);
    };
  }

  onUnmounted(() => {
    // 组件卸载不移除全局observer，保持其他组件可用
  });

  return {
    colors: themeColors,
    onThemeChange,
    refreshColors: () => {
      themeColors.value = getThemeColors();
    },
  };
}
